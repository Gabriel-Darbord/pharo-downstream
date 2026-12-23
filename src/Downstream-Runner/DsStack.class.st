"
I describe a stack as data: for each frame, its method, the class of its receiver and the package of the method. I stop at the frame that runs the test or the load, because the frames below are the same for every error, and after `limit` frames, because an endless recursion has millions.

```smalltalk
(DsStack on: thisContext) frames
```
"
Class {
	#name : 'DsStack',
	#superclass : 'Object',
	#instVars : [
		'context',
		'limit'
	],
	#category : 'Downstream-Runner',
	#package : 'Downstream-Runner'
}

{ #category : 'accessing' }
DsStack class >> classNameOf: anObject [
	"Read the class without a message to the object, which can be a proxy."

	^ (thisContext objectClass: anObject) name asString
]

{ #category : 'instance creation' }
DsStack class >> on: aContext [

	^ self new
		  context: aContext;
		  yourself
]

{ #category : 'accessing' }
DsStack >> context: aContext [

	context := aContext
]

{ #category : 'private' }
DsStack >> describe: aContext [

	| method className |
	method := self methodOf: aContext.
	className := method methodClass ifNil: [ '?' ] ifNotNil: [ :class | class name ].
	^ OrderedDictionary new
		  at: 'method' put: ('{1}>>{2}' format: {
						   className.
						   method selector });
		  at: 'receiver' put: (self class classNameOf: aContext receiver);
		  at: 'package' put: (self packageNameOf: method);
		  yourself
]

{ #category : 'accessing' }
DsStack >> frames [

	| frames current |
	frames := OrderedCollection new.
	current := context.
	[ current isNil or: [ frames size >= limit or: [ self isBoundary: current ] ] ] whileFalse: [
			frames add: (self describe: current).
			current := current sender ].
	^ frames asArray
]

{ #category : 'initialization' }
DsStack >> initialize [

	super initialize.
	limit := 60
]

{ #category : 'private' }
DsStack >> isBoundary: aContext [
	"The frames of SUnit and of my own package come below what the project does."

	| method |
	method := self methodOf: aContext.
	^ (method selector == #runCase and: [ method methodClass == TestCase ]) or: [ (self packageNameOf: method) = 'Downstream-Runner' ]
]

{ #category : 'accessing' }
DsStack >> limit: anInteger [

	limit := anInteger
]

{ #category : 'private' }
DsStack >> methodOf: aContext [

	^ aContext compiledCode method
]

{ #category : 'private' }
DsStack >> packageNameOf: aMethod [
	"A method that is no longer installed has no package."

	^ [ aMethod package name asString ]
		  on: Error
		  do: [ '' ]
]
