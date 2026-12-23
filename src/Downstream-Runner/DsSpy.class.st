"
I take the place of a method in its class and tell the first time that it runs. The VM sends me `run:with:in:` when the method is called. I send no message before I have remembered the call, so that I can spy on methods of the kernel too.

I tell which of the methods that a change touches a failing test goes through. I tell it at once, because the test may never end, or crash the VM.

```smalltalk
| spy |
spy := DsSpy on: OrderedCollection >> #addFirst: do: [ Transcript show: 'hit' ].
spy dsInstall.
[ OrderedCollection new addFirst: 1 ] ensure: [ spy dsRemove ]
```
"
Class {
	#name : 'DsSpy',
	#superclass : 'ProtoObject',
	#instVars : [
		'spiedMethod',
		'spiedClass',
		'hit',
		'onHit'
	],
	#category : 'Downstream-Runner',
	#package : 'Downstream-Runner'
}

{ #category : 'instance creation' }
DsSpy class >> on: aCompiledMethod do: aBlock [
	"A spy passes `yourself` on to its method, so the usual cascade would answer the method."

	| spy |
	spy := self basicNew.
	spy dsMethod: aCompiledMethod onHit: aBlock.
	^ spy
]

{ #category : 'delegation' }
DsSpy >> doesNotUnderstand: aMessage [
	"Tools read the method dictionary and expect a method."

	^ aMessage sendTo: spiedMethod
]

{ #category : 'installation' }
DsSpy >> dsInstall [

	self dsPut: self
]

{ #category : 'initialization' }
DsSpy >> dsMethod: aCompiledMethod onHit: aBlock [

	spiedMethod := aCompiledMethod.
	spiedClass := aCompiledMethod methodClass.
	onHit := aBlock.
	hit := false
]

{ #category : 'installation' }
DsSpy >> dsPut: aMethodOrSpy [
	"The method dictionary itself: compiling or announcing would change what is watched."

	spiedClass methodDict at: spiedMethod selector put: aMethodOrSpy.
	spiedMethod selector flushCache
]

{ #category : 'installation' }
DsSpy >> dsRemove [

	self dsPut: spiedMethod
]

{ #category : 'evaluating' }
DsSpy >> run: aSelector with: anArray in: aReceiver [
	"The VM sends this when the method I replace is called. Any other message here could come back to me, so I remember the call before I tell it."

	hit ifFalse: [
			hit := true.
			onHit value ].
	^ aReceiver withArgs: anArray executeMethod: spiedMethod
]
