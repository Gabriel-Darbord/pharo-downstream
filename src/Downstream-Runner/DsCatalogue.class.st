"
I write down classes with their methods, one JSON object per line. The difference between the catalogues of two images is the change: what was removed, renamed or written again. The catalogue of a project says which methods of Pharo it overrides or extends.

I write every package of the image unless I am given some. My own packages are left out.

```smalltalk
'catalogue.jsonl' asFileReference writeStreamDo: [ :s |
	(DsCatalogue on: s) writeAll ]
```
"
Class {
	#name : 'DsCatalogue',
	#superclass : 'Object',
	#instVars : [
		'stream',
		'packages'
	],
	#category : 'Downstream-Runner',
	#package : 'Downstream-Runner'
}

{ #category : 'instance creation' }
DsCatalogue class >> on: aStream [

	^ self new
		  stream: aStream;
		  yourself
]

{ #category : 'writing' }
DsCatalogue class >> writeFile: aString [
	"Write the whole image."

	(File named: aString) writeStreamDo: [ :binary |
			| buffered |
			buffered := ZnBufferedWriteStream on: (ZnCharacterWriteStream on: binary encoding: 'utf8').
			(self on: buffered) writeAll.
			buffered flush ]
]

{ #category : 'initialization' }
DsCatalogue >> initialize [

	super initialize.
	packages := self class packageOrganizer packages
]

{ #category : 'private' }
DsCatalogue >> namesOf: aCollection [

	^ (aCollection collect: [ :each | each asString ] as: Array) sort
]

{ #category : 'accessing' }
DsCatalogue >> packages: aCollection [

	packages := aCollection
]

{ #category : 'accessing' }
DsCatalogue >> stream: aStream [

	stream := aStream
]

{ #category : 'writing' }
DsCatalogue >> write [

	packages do: [ :each | (each name asString beginsWith: 'Downstream-') ifFalse: [ self writePackage: each ] ]
]

{ #category : 'writing' }
DsCatalogue >> writeAll [
	"The whole image, with the globals that are no class."

	self write.
	self writeGlobals
]

{ #category : 'private' }
DsCatalogue >> writeClass: aClass in: aPackage [

	self writeLine: {
			('kind' -> 'class').
			('name' -> aClass name asString).
			('package' -> aPackage name asString).
			('superclass' -> (aClass superclass ifNotNil: [ :class | class name asString ])).
			('slots' -> (self namesOf: aClass slotNames)).
			('classSlots' -> (self namesOf: aClass classSide slotNames)).
			('classVariables' -> (self namesOf: aClass classVarNames)).
			('traits' -> (self namesOf: (aClass traits collect: [ :each | each name ]))) }
]

{ #category : 'private' }
DsCatalogue >> writeGlobals [
	"The other name of a class, such as a deprecated alias, is a global too."

	self class environment associations do: [ :each |
			| className |
			className := (each value isKindOf: Behavior) ifTrue: [ each value name asString ].
			className = each key asString ifFalse: [
					self writeLine: {
							('kind' -> 'global').
							('name' -> each key asString).
							('class' -> (DsStack classNameOf: each value)).
							('alias' -> className) } ] ]
]

{ #category : 'private' }
DsCatalogue >> writeLine: associations [

	stream
		nextPutAll: (STONJSON toString: (OrderedDictionary newFrom: associations));
		lf
]

{ #category : 'private' }
DsCatalogue >> writeMethod: aMethod in: aPackage [
	"A method that comes from a trait is written with the trait."

	aMethod isFromTrait ifTrue: [ ^ self ].
	self writeLine: {
			('kind' -> 'method').
			('class' -> aMethod methodClass name asString).
			('selector' -> aMethod selector asString).
			('package' -> aPackage name asString).
			('protocol' -> (aMethod protocolName ifNil: [ '' ]) asString).
			('source' -> aMethod sourceCode withUnixLineEndings) }
]

{ #category : 'private' }
DsCatalogue >> writePackage: aPackage [

	aPackage definedClasses do: [ :each | self writeClass: each in: aPackage ].
	aPackage methods do: [ :each | self writeMethod: each in: aPackage ]
]
