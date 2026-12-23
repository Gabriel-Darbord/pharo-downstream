"
I put back a small part of what a change took away or wrote again, before a project loads. If a test then passes, that part is what broke it, and the cause is no longer a guess.

A probe is a dictionary. `kind` says what to put back:

- `method`: `class`, `protocol` and `source` of a method. The name of a class side ends in ` class`.
- `classVariable`: `class` and `name`.
- `alias`: `name` of a global that is gone, and `target`, the class that has replaced it.
- `without`: `class` and `selector` of a method to remove, because the change added it.

```smalltalk
(DsProbe journal: (DsJournal on: Transcript)) apply: {
	'kind' -> 'classVariable'.
	'class' -> 'OSPlatform'.
	'name' -> 'EventLoopProcess' } asDictionary
```
"
Class {
	#name : 'DsProbe',
	#superclass : 'Object',
	#instVars : [
		'journal'
	],
	#category : 'Downstream-Runner',
	#package : 'Downstream-Runner'
}

{ #category : 'accessing' }
DsProbe class >> classNamed: aString [
	"Answer the class, or the class side when the name ends in ` class`, or nil."

	^ (aString endsWith: ' class')
		  ifTrue: [ (self classNamed: (aString allButLast: 6)) ifNotNil: [ :class | class classSide ] ]
		  ifFalse: [ self environment at: aString asSymbol ifAbsent: [ nil ] ]
]

{ #category : 'instance creation' }
DsProbe class >> journal: aJournal [

	^ self new
		  journal: aJournal;
		  yourself
]

{ #category : 'applying' }
DsProbe >> apply: aDictionary [
	"What cannot be put back is written down: a run without it proves nothing."

	[ self perform: (self selectorFor: (aDictionary at: 'kind')) with: aDictionary ]
		on: Error
		do: [ :e | journal event: 'probe-error' with: { ('probe' -> aDictionary) } exception: e ]
]

{ #category : 'private' }
DsProbe >> applyAlias: aDictionary [

	self class environment
		at: (aDictionary at: 'name') asSymbol
		put: (self class environment at: (aDictionary at: 'target') asSymbol)
]

{ #category : 'applying' }
DsProbe >> applyAll: aCollection [

	aCollection do: [ :each | self apply: each ]
]

{ #category : 'private' }
DsProbe >> applyClassVariable: aDictionary [

	(self classOf: aDictionary) addClassVarNamed: (aDictionary at: 'name') asSymbol
]

{ #category : 'private' }
DsProbe >> applyMethod: aDictionary [

	(self classOf: aDictionary) compile: (aDictionary at: 'source') classified: (aDictionary at: 'protocol')
]

{ #category : 'private' }
DsProbe >> applyWithout: aDictionary [

	(self classOf: aDictionary) removeSelector: (aDictionary at: 'selector') asSymbol
]

{ #category : 'private' }
DsProbe >> classOf: aDictionary [

	^ (self class classNamed: (aDictionary at: 'class')) ifNil: [ self error: 'There is no class ' , (aDictionary at: 'class') ]
]

{ #category : 'accessing' }
DsProbe >> journal: aJournal [

	journal := aJournal
]

{ #category : 'private' }
DsProbe >> selectorFor: aString [

	^ (Dictionary newFromPairs:
		   #( 'method' #applyMethod: 'classVariable' #applyClassVariable: 'alias' #applyAlias: 'without' #applyWithout: )) at: aString
]
